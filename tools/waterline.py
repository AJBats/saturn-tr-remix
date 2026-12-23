"""Lara's waterline while she treads water, worked out once as the level is
packed: which of her points stand above the surface.

At the surface the game holds her origin at the water's height plus one
(lara.h, surfacing: pos.y = waterLevel + 1), with no pitch or roll. Each of
her surface animations' keyframes (her states SURF_TREAD, SURF_SWIM,
SURF_BACK, SURF_LEFT, SURF_RIGHT) is posed from her skeleton; a point is
above the water (dry) when it stands higher than the surface in most of
them. The meshes of the models that lend her joints meshes (pistols,
shotgun, magnums, Uzis, the Midas gold) are posed at the same joints, but
those that are one of her own meshes: a lender's joints it lends nothing
at hold her hips' mesh.

    masks(lvl, records, item) -> {level mesh index: [uint32 words]}, for the
    meshes with a point above the water

records: each level mesh's record in the store's layout (pack_level.py
write_mesh_record), whose vertex order the masks follow, bit k of word
k >> 5 for its vertex k. item: pack_level.py's ITEM names.
"""
import struct

import diet
import facepack

SURFACE_STATES = (33, 34, 47, 48, 49)   # lara.h STATE_SURF_TREAD, _SWIM, _BACK, _LEFT, _RIGHT
LENDERS = ("LARA", "LARA_PISTOLS", "LARA_SHOTGUN", "LARA_MAGNUMS", "LARA_UZIS", "LARA_SPEC")


def surface_frames(lvl, lara):
    frames = []
    for ai in diet.model_anims(lvl, lara):
        if lvl.anims[ai]["state"] in SURFACE_STATES:
            frames += diet.keyframes(lvl, lara, ai)
    return frames


def joint_transforms(parents, offsets, frame):
    """Each joint's transform to her origin in one frame."""
    out = []
    for j, parent in enumerate(parents):
        R = diet.rot(*frame["r"][j * 3:j * 3 + 3])
        if parent < 0:
            out.append((R, list(frame["p"])))
        else:
            M = out[parent]
            out.append((diet.matmul(M[0], R), diet.apply(M, offsets[j])))
    return out


def vertices(record):
    count = record[10]
    return [struct.unpack_from(">3h", record, facepack.MESH_HEADER + 6 * k) for k in range(count)]


def masks(lvl, records, item, report=None):
    lara = next((m for m in lvl.models if m["type"] == item["LARA"]), None)
    if lara is None:
        return {}
    frames = surface_frames(lvl, lara)
    if not frames:
        return {}
    parents, offsets = diet.skeleton(lvl, lara)
    poses = [joint_transforms(parents, offsets, f) for f in frames]
    out, posed = {}, set()
    for name in LENDERS:
        model = next((m for m in lvl.models if m["type"] == item[name]), None)
        if model is None:
            continue
        for j in range(min(model["count"], lara["count"])):
            index = model["start"] + j
            vs = vertices(records[index])
            if not vs or records[index] in posed:
                continue
            posed.add(records[index])
            words = [0] * ((len(vs) + 31) // 32)
            unsure = 0
            for k, v in enumerate(vs):
                above = sum(1 for pose in poses if diet.apply(pose[j], v)[1] < -1)    # the surface: her origin - 1
                if 2 * above > len(poses):
                    words[k >> 5] |= 1 << (k & 31)
                if 0 < above < len(poses):
                    unsure += 1
            if any(words):
                out[index] = words  # a mesh wholly under the water wobbles whole, as the rest
            if report is not None:
                dry = sum(bin(w).count("1") for w in words)
                report.append((name, j, index, len(vs), dry, unsure))
    return out
