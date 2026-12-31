"""Faces packed for the new face stage (lab/faces.h): what a face's VDP1
command takes from the level, made ready once, so the stage copies it.

A material is a command's first three words and what may be done to them:
the control word (the command, a texture's flip, and a jump to CMDLINK: the
stage chains each command to the one before it in its bucket), the draw mode
and colour
(or colour table), the character and its size; one for each texture and way
of drawing it that a face uses (a mesh triangle drawn as a parallelogram
keeps its end codes, so it takes a material of its own). Material 0 is the
shadow's.

A mesh's faces are its quads, then its triangles, as the game adds them:
each with its corners as byte offsets, from its parent's job's first vertex
where it has corners on its parent's (FaceSet.back), else from its own, and its
material. A triangle is drawn as the parallelogram v0, x, x + y - v0, y, its
v0 at corner A or D, where x, y are v1, v2 or (swapped) v2, v1; or, coloured
or marked so, as a quad with D = C. Its corners are kept as given: its back
face test is theirs.
"""
import os
import struct
import zlib

VERTEX_BYTES = 8
FACE_TYPE_SHIFT = 14
FACE_TEXTURE = 0x3FFF
FACE_TYPE_F, FACE_TYPE_AVG = 1, 10
TEX_ATTR_AKILL, TEX_ATTR_DIR, TEX_ATTR_UNLIT = 0x0001, 0x0030, 0x0100
TEX_ATTR_NO_FAST = 0x0200   # drawn without the fast shrink (saturn/no_fast); the packer's alone, the game ignores it
TEX_ATTR_HALF = 0x0400      # drawn half-transparent (saturn/mips); the packer's alone
CMD_DISTORTED_SPRITE, CMD_POLYGON, CMD_SKIP, CMD_JUMP = 0x0002, 0x0004, 0x4000, 0x1000
PMOD_GOURAUD, PMOD_LUT16, PMOD_SPD_OFF, PMOD_ECD_OFF, PMOD_MESH = 0x0004, 0x0008, 0x0040, 0x0080, 0x0100
PMOD_HSS = 0x1000
PMOD_HALF = 0x0003            # colour calculation: half-transparent (with gouraud: both)
PMOD_NO_ECD_SPD = PMOD_SPD_OFF | PMOD_ECD_OFF
BLACK = 0x8000
MESH_HEADER = 20
MESH_NEAR_CUT = 255     # in a mesh's 'how far back': a near cut mesh's, with nothing back (FaceSet.back's top bit)
SET_NEAR_CUT = 0x8000
MESH_LIGHT_NORMALS, MESH_LIGHT_SHADES = 1, 2

MATERIAL = struct.Struct('>4I')         # faces.h Material
QUAD = struct.Struct('>4H2H')           # faces.h FaceQuad
QUAD_UPRIGHT = 1        # ... its half, of a quad that is no card: its plane stands upright in the mesh
QUAD_SIDE_SHIFT = 1     # ... and, << this, the side of the mesh's bounds it lies on: 1 -x, 2 +x, 3 -z, 4 +z (0 none)
QUAD_LOW = 16           # ... such a quad wholly in the lower half of the mesh's height
THIN_EDGE = 200         # thin_edges
QUAD_ENDS_SHIFT = 5     # ... and, from this bit, two bits a corner: the corner is on the side's upright edge at the
                        # low (1) or the high (2) end of the mesh's bounds along the side
TRIANGLE = struct.Struct('>4H2H')       # faces.h FaceTriangle
SET = struct.Struct('>4H')              # faces.h FaceSet
SET_GROUP, SET_MOVED, SET_MORE = 0x8000, 0x4000, 0x2000      # in its triangles; more: another set of the mesh follows
SET_TRIANGLES = 0x7F

MAT_SHADEABLE = 1           # a shaded copy of its colour table may stand in for gouraud
TRI_PARALLELOGRAM = 1       # FaceTriangle.flags
TRI_V0_AT_D = 2
TRI_SWAP = 4


class Materials:
    """The level's materials, each made once."""

    def __init__(self, textures, palette, texture_pmod):
        self.textures = textures            # (srca, colr, size, attr, color) each
        self.palette = palette
        self.pmod = texture_pmod
        self.index = {}
        self.data = bytearray()
        self.add(('shadow',), CMD_POLYGON << 16, (PMOD_NO_ECD_SPD | PMOD_MESH) << 16 | BLACK, 0, 0)

    def add(self, key, w0, w1, w2, flags):
        if key not in self.index:
            self.index[key] = len(self.data) // MATERIAL.size
            self.data += MATERIAL.pack(w0 | CMD_JUMP << 16, w1, w2, flags)
        return self.index[key]

    def face(self, flags, parallelogram):
        """render.cpp faceMaterial, for a mesh face's flags."""
        kind = (flags >> FACE_TYPE_SHIFT) & 15
        index = flags & FACE_TEXTURE
        if kind == FACE_TYPE_F:
            return self.add(('colour', index), CMD_POLYGON << 16,
                            (PMOD_NO_ECD_SPD | PMOD_GOURAUD) << 16 | self.palette[index], 0, 0)
        srca, colr, size, attr, color = self.textures[index]
        if kind == FACE_TYPE_AVG or not srca:
            if kind != FACE_TYPE_AVG and attr & TEX_ATTR_AKILL:
                return self.add(('skip',), CMD_SKIP << 16, 0, 0, 0)
            return self.add(('mean', index), CMD_POLYGON << 16, (PMOD_NO_ECD_SPD | PMOD_GOURAUD) << 16 | color, 0, 0)
        pmod = self.pmod
        if not parallelogram:
            pmod |= PMOD_ECD_OFF        # end codes trim parallelograms to their triangle
        if not attr & TEX_ATTR_AKILL:
            pmod |= PMOD_SPD_OFF        # colour 0 is opaque
        if attr & TEX_ATTR_UNLIT:
            pmod &= ~PMOD_GOURAUD       # its texels as they are (the crystal's)
        if attr & TEX_ATTR_NO_FAST:
            pmod &= ~PMOD_HSS           # every texel along a shrunk line read
        if attr & TEX_ATTR_HALF:
            pmod |= PMOD_HALF           # half of what is behind it kept
        shadeable = MAT_SHADEABLE if pmod & 0x3F == PMOD_LUT16 | PMOD_GOURAUD else 0
        return self.add(('texture', index, parallelogram), (CMD_DISTORTED_SPRITE | (attr & TEX_ATTR_DIR)) << 16,
                        pmod << 16 | colr, srca << 16 | size, shadeable)

    def bytes(self):
        return bytes(self.data)


FACE_DEPTHS = {}        # the level's (read_face_depths)


def read_face_depths(level):
    """saturn/face_depths/<level>.txt: how much farther a face of a cutscene's actor is sorted than its middle lies, in
    units of depth (renderer/blocks.cpp facesMeshExact): a line a mesh, by its vertices (mesh_key), then its faces by
    their corners, "a.b.c.d:by". Fitted to the cutscene's own frames (tools/facedepths.py)."""
    FACE_DEPTHS.clear()
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "saturn", "face_depths", f"{level}.txt")
    if not os.path.exists(path):
        return
    with open(path) as f:
        for words in (line.split("#")[0].split() for line in f):
            for word in words[1:]:
                corners, by = word.split(":")
                if not -128 <= int(by) <= 127:
                    raise ValueError(f"{path}: {words[0]} {word}: past a byte")
                FACE_DEPTHS.setdefault(words[0], {})[tuple(int(c) for c in corners.split("."))] = int(by)


def mesh_key(mesh):
    return f"{zlib.crc32(bytes(mesh[MESH_HEADER:MESH_HEADER + 6 * mesh[10]])):08x}"


def nudged(faces, nudges):
    """A mesh's FaceSet (mesh_faces) as one for each nudge its faces have (nudges: a face's, quads first), the faces
    that have none first: faces.h SET_MORE."""
    quads, triangles, cards, back = SET.unpack_from(faces)
    if cards or len(nudges) != quads + triangles:
        raise ValueError("nudges for a mesh with other faces")
    out, was = bytearray(), 0
    kinds = [0] + sorted(set(nudges) - {0})
    for nudge in kinds:
        own = [k for k, n in enumerate(nudges) if n == nudge]
        more = SET_GROUP | (SET_MOVED if nudge else 0) | (SET_MORE if nudge != kinds[-1] else 0) if kinds[1:] else 0
        out += SET.pack(sum(k < quads for k in own), sum(k >= quads for k in own) | more, 0,
                        2 * (nudge - was) & 0xFFFF if nudge else back)
        out += b"".join(faces[SET.size + QUAD.size * k:][:QUAD.size] for k in own)
        was = nudge
    return bytes(out)


def own_quads(mesh):
    """A mesh record's vertices and its quads' corners (mesh_faces has the layout)."""
    count, lighting = mesh[10], mesh[11]
    quads, = struct.unpack_from('>h', mesh, 12)
    at = MESH_HEADER + 6 * count
    if lighting == MESH_LIGHT_NORMALS:
        at += 4 * count
    elif lighting == MESH_LIGHT_SHADES:
        at += (count + 1) & ~1
    return ([struct.unpack_from('>3h', mesh, MESH_HEADER + 6 * i) for i in range(count)],
            [struct.unpack_from('>4B', mesh, at + 6 * k + 2) for k in range(quads)])


def thin_edges(mesh, by):
    """nudged()'s for a door: by for each of its quads with an edge shorter than THIN_EDGE, its edges, not its panels."""
    own, quads = own_quads(mesh)
    out = []
    for q in quads:
        short = max(q) < len(own) and min(sum((own[q[k]][n] - own[q[k - 1]][n]) ** 2 for n in range(3))
                                          for k in range(4)) < THIN_EDGE * THIN_EDGE
        out.append(by if short else 0)
    return out + [0] * struct.unpack_from('>h', mesh, 14)[0]


def on_top(mesh, by):
    """... for a mine cart: by for each quad of what stands on a flat part of it, with quads under that and others on it."""
    own, quads = own_quads(mesh)
    heights = [{own[i][1] for i in q} if max(q) < len(own) else set() for q in quads]   # y runs down
    known = [h for h in heights if h]
    shelf = next((h for flat in known if len(flat) == 1 for h in flat
                  if any(max(q) > h and min(q) >= h for q in known) and any(min(q) < h and max(q) <= h for q in known)
                  and not any(min(q) < h < max(q) for q in known)), None)
    out = [by if shelf is not None and h and max(h) <= shelf and min(h) < shelf else 0 for h in heights]
    return out + [0] * struct.unpack_from('>h', mesh, 14)[0]


def mesh_faces(mesh, materials):
    """A mesh as the game keeps it (tools/pack_level.py write_mesh_record:
    the header ending in how far back its parent's job lies and its cards'
    count, its vertices with each card's four (its ends, then copies of the
    second and the first) last, their lighting, quads, triangles, then the
    cards: uint16 half (a facing card's length / 2 above it), uint16 face
    flags) to its FaceSet, the cards as its last quads. A corner past its
    vertices is its parent's."""
    vcount = mesh[10]
    lighting = mesh[11]
    quads, triangles = struct.unpack_from('>hh', mesh, 12)
    near_cut = mesh[18] == MESH_NEAR_CUT
    back = 0 if near_cut else mesh[18] * 4 * VERTEX_BYTES
    cards = mesh[19]

    def corner(i):
        return i * VERTEX_BYTES + back if i < vcount else (i - vcount) * VERTEX_BYTES
    at = MESH_HEADER + 6 * vcount
    if lighting == MESH_LIGHT_NORMALS:
        at += 4 * vcount
    elif lighting == MESH_LIGHT_SHADES:
        at += (vcount + 1) & ~1
    own = [struct.unpack_from('>3h', mesh, MESH_HEADER + 6 * i) for i in range(vcount)]

    def upright(a, b, c, d):
        if max(a, b, c, d) >= vcount:
            return 0
        p, q, r = own[a], own[b], own[c]
        u, v = [q[k] - p[k] for k in range(3)], [r[k] - p[k] for k in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        if 100 * n[1] * n[1] > n[0] * n[0] + n[1] * n[1] + n[2] * n[2]:
            return 0
        side = 0
        for axis, first in ((0, 1), (2, 3)):
            at = {own[i][axis] for i in (a, b, c, d)}
            if len(at) == 1:
                at = at.pop()
                if at == min(w[axis] for w in own):
                    side = first
                elif at == max(w[axis] for w in own):
                    side = first + 1
        middle = (min(w[1] for w in own) + max(w[1] for w in own)) // 2     # y runs down
        low = QUAD_LOW if side and min(own[i][1] for i in (a, b, c, d)) >= middle else 0
        ends = 0
        if side:
            along = 2 if side <= 2 else 0
            lo, hi = min(w[along] for w in own), max(w[along] for w in own)
            for k, i in enumerate((a, b, c, d)):
                ends |= (1 if own[i][along] == lo else 2 if own[i][along] == hi else 0) << (QUAD_ENDS_SHIFT + 2 * k)
        return QUAD_UPRIGHT | side << QUAD_SIDE_SHIFT | low | ends

    if triangles > 127:         # facesmesh.s
        raise ValueError(f"a mesh of {triangles} triangles")

    depths = FACE_DEPTHS.get(mesh_key(mesh), {})
    whole = len(depths)
    placed = []

    def farther(*corners):
        """The face's place in face_depths, in a byte."""
        if corners in depths:
            placed.append(corners)
        return depths.get(corners, 0) & 0xFF

    out = bytearray(SET.pack(quads + cards, triangles, cards, SET_NEAR_CUT if near_cut else back))
    for _ in range(quads):
        flags, a, b, c, d = struct.unpack_from('>H4B', mesh, at)
        at += 6
        marks = upright(a, b, c, d)
        if whole:       # in place of the ends, which only a push block's sides use
            marks = marks & ~(0xFF << QUAD_ENDS_SHIFT) | farther(a, b, c, d) << QUAD_ENDS_SHIFT
        out += QUAD.pack(corner(a), corner(b), corner(c), corner(d), materials.face(flags, False), marks)
    card_at = at + 6 * triangles
    first = vcount - 4 * cards
    for k in range(cards):
        half, flags = struct.unpack_from('>HH', mesh, card_at + 4 * k)
        v = corner(first + 4 * k)
        out += QUAD.pack(v, v + VERTEX_BYTES, v + 2 * VERTEX_BYTES, v + 3 * VERTEX_BYTES,
                         materials.face(flags, False), half)
    for _ in range(triangles):
        flags, v0, v1, v2, arrangement = struct.unpack_from('>H4B', mesh, at)
        at += 6
        kind = (flags >> FACE_TYPE_SHIFT) & 15
        # render.cpp faceAddMeshTriangles
        if kind in (FACE_TYPE_F, FACE_TYPE_AVG) or arrangement & 0x80:
            out += TRIANGLE.pack(corner(v0), corner(v1), corner(v2), 0, materials.face(flags, False), farther(v0, v1, v2))
            continue
        tri = TRI_PARALLELOGRAM | (TRI_V0_AT_D if arrangement & 1 else 0) | (TRI_SWAP if arrangement & 2 else 0)
        out += TRIANGLE.pack(corner(v0), corner(v1), corner(v2), tri, materials.face(flags, True), farther(v0, v1, v2))
    if len(set(placed)) != whole:
        raise ValueError(f"face_depths: mesh {mesh_key(mesh)} has no faces {sorted(set(depths) - set(placed))}")
    return bytes(out)
