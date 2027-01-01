"""The mesh store: a level's meshes as the renderer reads them
(renderer/types.h MeshStore), made from the meshes in the game's layout
(pack_level.py write_mesh_record: the Mesh header, its vertices, normals or shades,
quads and triangles). The level packer writes one for the whole level
(DATA/<level>.MSH); the lab's scenes carry one of the meshes they draw.

    build(meshes, index, textures, palette, pmod) -> bytes

meshes: each mesh's bytes in the game's layout, once each; index: each
level mesh's place in meshes, or NO_MESH; textures: the level's texture
entries (srca, colr, size, attr, color); palette: its 256 colours; pmod:
textured faces' draw mode; crystal: the save crystal's section
(renderer/types.h CrystalArt), or none.

The store: its header (MeshStore), each level mesh's record (uint16), each
record's offset in the store (uint32), each record's faces' offset from that
table's start (uint32: facepack's FaceSet), the materials (facepack
Material); then the records, each the mesh's 20-byte header as the game
keeps it, its groups for meshrot.dsp (4 vertices each: lit by normals, the 4
normals' bytes + 128 then the 4 vertices' int16 x y z, 10 longwords; else
the vertices alone, 6), its shades (a byte a vertex, to a longword), its
faces; then the crystal's section (renderer/types.h CrystalArt); then the
distant dead bodies' table (renderer/bodies.h BodyFar); then the waterline's
(renderer/types.h MeshWaterline: tools/waterline.py's masks by record); then
the panels drawn simpler far off (renderer/types.h MeshMip); then the trees (renderer/types.h MeshPlant); then the
statics reaching through a portal of their room (renderer/types.h MeshStore.reach); last, from a 16-byte boundary, orders
(the orders of the ring's items' faces, tools/ringorder.py section, 16-byte), then the records and faces of ring's meshes (indices into meshes: those only the inventory's ring draws), which the game keeps
away from the rest (renderer/types.h MeshStore.ring). nudges: {a mesh: its faces' nudges} (facepack.nudged).
"""
import struct

import facepack

MAGIC = 0x4D53483B          # 'MSH;'
HEADER = struct.Struct('>16I')
NO_MESH = 0xFFFF


def groups(mesh):
    """A mesh's vertices (and normals) as meshrot.dsp reads them
    (renderer/vertices.cpp packMesh): its last group's spare vertices 0."""
    count, lighting = mesh[10], mesh[11]
    at = facepack.MESH_HEADER
    vertices = [struct.unpack_from('>3h', mesh, at + 6 * k) for k in range(count)]
    normals = None
    if lighting == facepack.MESH_LIGHT_NORMALS:
        n = at + 6 * count
        normals = [struct.unpack_from('>3b', mesh, n + 4 * k) for k in range(count)]
    out = bytearray()
    for g in range(0, count, 4):
        if normals:
            for k in range(g, g + 4):
                if k < count:
                    out += bytes(((c + 128) & 0xFF) for c in normals[k]) + b'\0'
                else:
                    out += bytes(4)
        for k in range(g, g + 4):
            out += struct.pack('>3h', *(vertices[k] if k < count else (0, 0, 0)))
    return bytes(out)


def shades(mesh):
    """A pre-lit mesh's shades, a byte a vertex, to a longword; else none."""
    count = mesh[10]
    if mesh[11] != facepack.MESH_LIGHT_SHADES:
        return b''
    at = facepack.MESH_HEADER + 6 * count
    data = mesh[at:at + count]
    return data + bytes(-len(data) % 4)


def waterline_section(dry):
    """dry: {record: its words}: a count, each record and its first word,
    then the words."""
    entries, words = [], []
    for record in sorted(dry):
        entries.append((record, len(words)))
        words += dry[record]
    return struct.pack(f'>I{2 * len(entries)}H{len(words)}I', len(entries),
                       *[x for e in entries for x in e], *words)


def build(meshes, index, textures, palette, pmod, crystal=b'', bodies=b'', dry=None, mips=b'', plants=b'',
          reach=b'', view=b'', ring=(), nudges=None,
          orders=b''):
    materials = facepack.Materials(textures, palette, pmod)
    records = []
    for mesh in meshes:
        faces = facepack.mesh_faces(mesh, materials)
        if nudges and mesh in nudges:
            faces = facepack.nudged(faces, nudges[mesh])
        records.append((bytes(mesh[:facepack.MESH_HEADER]) + groups(mesh) + shades(mesh), faces))
    material_bytes = materials.bytes()

    index_at = HEADER.size
    meshes_at = (index_at + 2 * len(index) + 3) & ~3
    sets_at = meshes_at + 4 * len(records)
    materials_at = sets_at + 4 * len(records)
    at = materials_at + len(material_bytes)
    offsets, set_offsets = [0] * len(records), [0] * len(records)
    heads = {}      # records with the same header and corners (a tree and its small one) keep them once

    def lay(which, at):
        body = bytearray()
        for i in which:
            head, faces = records[i]
            if head not in heads:
                heads[head] = at + len(body)
                body += head
            offsets[i] = heads[head]
            set_offsets[i] = at + len(body) - sets_at
            body += faces
            body += bytes(-len(body) % 4)
        return body

    body = lay([i for i in range(len(records)) if i not in ring], at)
    crystal_at = (at + len(body)) if crystal else 0
    crystal = crystal + bytes(-len(crystal) % 4)
    bodies_at = (at + len(body) + len(crystal)) if bodies else 0
    bodies = bodies + bytes(-len(bodies) % 4)
    waterline = waterline_section(dry) if dry else b''
    waterline_at = (at + len(body) + len(crystal) + len(bodies)) if waterline else 0
    waterline = waterline + bytes(-len(waterline) % 4)
    mips_at = (at + len(body) + len(crystal) + len(bodies) + len(waterline)) if mips else 0
    mips = mips + bytes(-len(mips) % 4)
    plants_at = (at + len(body) + len(crystal) + len(bodies) + len(waterline) + len(mips)) if plants else 0
    plants = plants + bytes(-len(plants) % 4)
    reach_at = (at + len(body) + len(crystal) + len(bodies) + len(waterline) + len(mips) + len(plants)) if reach else 0
    reach = reach + bytes(-len(reach) % 4)
    view_at = (at + len(body) + len(crystal) + len(bodies) + len(waterline) + len(mips) + len(plants) +
               len(reach)) if view else 0
    view = view + bytes(-len(view) % 4)
    end = at + len(body) + len(crystal) + len(bodies) + len(waterline) + len(mips) + len(plants) + len(reach) + len(view)
    ring_at = (end + 15) & ~15 if ring else 0
    ring_body = orders + lay(sorted(ring), ring_at + len(orders))
    out = bytearray(HEADER.pack(MAGIC, len(index), len(records), len(material_bytes) // facepack.MATERIAL.size,
                                index_at, meshes_at, sets_at, materials_at, crystal_at, bodies_at, waterline_at,
                                mips_at, plants_at, reach_at, view_at, ring_at))
    out += struct.pack(f'>{len(index)}H', *index)
    out += bytes(meshes_at - len(out))
    out += struct.pack(f'>{len(offsets)}I', *offsets)
    out += struct.pack(f'>{len(set_offsets)}I', *set_offsets)
    out += material_bytes
    out += body
    out += crystal
    out += bodies
    out += waterline
    out += mips
    out += plants
    out += reach
    out += view
    if ring:
        out += bytes(ring_at - len(out)) + ring_body
    return bytes(out)
