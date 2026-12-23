"""Writes saturn/ps1_gaps/<LEVEL>.txt: the places where the PlayStation's level differs from the Saturn's and
the user chose the PlayStation's (OPEN_ISSUES.md 402-409, 378, 422; the PC's level files have them too). The packer
(tools/pack_level.py ps1_gaps) reads those files, so a build from the Saturn disc alone plays the same.

    python -I tools/ps1gaps.py <Saturn DATA dir> <PSXDATA dir>

What each file holds, one change a line, the Saturn level's own numbers:
    floor ROOM X Z [WORD...]        the sector's floor data in place of its own (none: no floor data)
    heights ROOM X Z FLOOR CEILING  the sector's floor and ceiling, in clicks of 256
    links ROOM X Z BELOW ABOVE      the rooms through the sector's floor and ceiling (255: none)
    item TYPE ROOM X Y Z YAW LIGHT FLAGS   an item added after the level's last, so no trigger's number moves
    flags ITEM HEX                  an item's flags
    drop ROOM X:Y:Z ...             the room's face with these corners (world units) taken out
    face ROOM TEXTURE [see] X:Y:Z ...   a face added; a corner the room lacks is made, with its nearest's light
    portal ROOM TO X:Y:Z ...    the room's one opening to room TO with these corners in place of its own
    box N ZFROM ZTO XFROM XTO FLOOR     pathfinding box N's place (N one past the last: a box added)
    overlaps N FLAGS [BOX...]       box N's overlap list (the boxes it opens onto) and its flags, put at the
                                    list's end
    sectorbox ROOM X Z BOX          the sector's box
    zone TAG FLIPPED N ZONE         box N's zone in one of the six zone lists (TAG GND_ZONE, GND_ZON2 or FLY_ZONE)
    sprites SEQ LEVEL               sprite sequence SEQ (an object's pictures) copied from the Saturn's LEVEL
    unplaced model TYPE             a model the PlayStation's level lacks and nothing places (no item; the code
                                    never makes one), left out with the meshes and animations only it uses
    unplaced static ID              so a static

And saturn/ps1_gaps/LARA.txt, for every level whose Lara has the animation as the Saturn's levels hold it:
    anim TYPE N BEGIN END_SATURN END        the model's animation N (its own count) ends at END, not END_SATURN
    commands TYPE N [OP:ARG:...]            its commands
    keyframe TYPE N K WORD...               its keyframe K, in the Saturn's word order
"""
import difflib
import os
import sys
from collections import Counter

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trpsx  # noqa: E402
import trsat  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# What is taken, by the PlayStation level's numbers: sectors (room, x, z) whose floor data and heights are
# copied, items appended, items whose flags are copied, rooms whose faces are made the PlayStation's, and
# Saturn items hidden. The comments say what each does in play.
TAKE = {
    "LEVEL6": dict(     # Palace Midas
        sectors=[
            # 404: the courtyard's south-west gorilla (10) wakes from the doorway rooms west and north of it,
            # the north one (9) as she comes in from the west
            (3, 1, 4), (3, 1, 5), (3, 1, 6), (4, 4, 1), (4, 4, 2), (4, 4, 3), (16, 3, 3),
            # 402: the nook in room 45's north wall that holds the large medipack, opened up to 512 high
            (45, 11, 1), (45, 12, 1), (45, 13, 1),
            (78, 2, 3),     # 409: the slope in the switch room's corner, and its box's floor with it
        ],
        rooms=[45, 78],
        boxes=True,
        items=[95, 107],    # 402: a save crystal in room 41; the large medipack in room 45's nook
    ),
    "LEVEL7A": dict(    # The Cistern
        items=[78, 79, 80],     # 402: spikes under two of room 61's crumbling tiles, a small medipack under a third
    ),
    "LEVEL8A": dict(    # City of Khamoon
        sectors=[(60, 7, 1)],   # 403: secret 3 counts in the lit hall (room 60, room 54 flipped) too
    ),
    "LEVEL8B": dict(    # Obelisk of Khamoon
        # 408: room 83's two mummies wake with Lara on its floor (pads), not with her anywhere over it
        sectors=[(83, x, z) for x in range(2, 10) for z in range(1, 8) if not (x >= 8 and z >= 5)] + [
            (75, 0, 2), (76, 3, 2),     # 409: the doorway between rooms 75 and 76 2,048 high, not 1,024
        ],
        rooms=[75, 76],
        items=[48],             # 402: a save crystal in room 41
        hide=[28],              # 402: the keyhole by Lara's start that nothing uses (a key put in it is lost)
        # 422: City of Khamoon's and the Sanctuary's spikes, boulder, slamming doors, underwater switch, doors 3
        # and 4, trapdoor 1 and three statics, which nothing in the Obelisk places, ~25 KB (the inventory's models
        # the PlayStation's level also lacks stay: the ring draws them)
        unplaced=dict(model=[37, 38, 42, 56, 59, 60, 65], static=[31, 38, 39]),
    ),
    "LEVEL8C": dict(    # Sanctuary of the Scion
        sectors=[
            (44, 1, 1),     # 407: the Scarab's gate, centaur and mutants go when she picks it up
            # 409: the opening between rooms 13 and 14 sealed with a slope, which gets a box of its own
            (13, 1, 5), (13, 1, 6), (14, 1, 4), (14, 1, 5),
            # 409: the flooded room's 15,360-high shaft with no room above (room 21 flipped) given a ceiling
            (53, 2, 13), (53, 3, 12), (53, 3, 13), (53, 4, 13), (53, 5, 13),
        ],
        rooms=[13, 14, 53],
        boxes=True,
        items=[23, 55],         # 402: save crystals in rooms 9 and 44
    ),
    "LEVEL10A": dict(   # Natla's Mines
        sectors=[
            (23, 6, 2),     # 405: the cowboy wakes as she crosses the hole in the ring of squares round the fuse
            (67, 6, 1), (68, 6, 6), (68, 6, 7),     # 405: Mr T's music opens gold door F for good
        ],
    ),
    "LEVEL10B": dict(   # Atlantis
        sectors=[
            # 406: the start: the lights go out with a flicker and come back by themselves (flip effect 16),
            # music track 5 a little way in, the eggs hatch in the dark too
            (12, 1, 1), (12, 1, 6), (12, 2, 6), (85, 1, 5), (85, 1, 6), (85, 1, 7), (85, 2, 5), (85, 2, 6),
            (85, 2, 7),
            (88, 3, 3), (89, 1, 1),     # 406: the two levers by the lava room work, not the squares before them
            (78, 4, 9),     # 406: the egg room's lever shows its camera 2 seconds
            (43, 1, 2),     # 409: the dip in room 43's floor (room 18 flipped) flat, its boxes with it
        ],
        rooms=[43],
        boxes=True,
        flags=[37],         # 406: the Uzis lie in the start room from the first, not hidden till the lights
        # 378: a dart's puff (object 160, 7 pictures), which the PlayStation's Atlantis has and the Saturn's lacks:
        # the Great Pyramid's, the puff every other level with darts has
        sprites=[(160, "LEVEL10C")],
    ),
}


def sector_words(floors, at):
    """A sector's floor data from index at, to its last word."""
    words = []
    while at:
        func = floors[at]
        words.append(func)
        at += 1
        kind = func & 0x1F
        if kind in (1, 2, 3):           # portal, floor slant, ceiling slant: one word
            words.append(floors[at])
            at += 1
        elif kind == 4:                 # trigger: its setup, then actions (a switch's, key's, pickup's item first)
            words.append(floors[at])
            at += 1
            while True:
                cmd = floors[at]
                words.append(cmd)
                at += 1
                if cmd >> 10 & 0x1F == 1:   # a camera: its second word ends the list
                    words.append(floors[at])
                    at += 1
                    if floors[at - 1] & 0x8000:
                        break
                elif cmd & 0x8000:
                    break
        if func & 0x8000:
            break
    return words


def renumber(words, items):
    """Floor data words with their items (activate, look at, a switch's/key's/pickup's) in the Saturn's numbers."""
    out, i = list(words), 0
    while i < len(out):
        kind = out[i] & 0x1F
        i += 1
        if kind in (1, 2, 3):
            i += 1
        elif kind == 4:
            i += 1
            while True:
                cmd = out[i]
                action = cmd >> 10 & 0x1F
                if action in (0, 6):
                    out[i] = cmd & ~0x3FF | items[cmd & 0x3FF]
                i += 1
                if action == 1:
                    i += 1
                    if out[i - 1] & 0x8000:
                        break
                elif cmd & 0x8000:
                    break
    return out


def item_key(it):
    return (it["type"], it["room"], it["x"], it["y"], it["z"])


def corners(room, face, n):
    return tuple((room.x + v[0], v[1], room.z + v[2]) for v in (room.vertices[i] for i in face[:n]))


def texture_map(sat, psx):
    """PlayStation room texture -> the Saturn's, from faces with the same corners in both."""
    votes = {}
    for rs, rp in zip(sat.rooms, psx.rooms):
        ours = {}
        for q in rs.quads:
            ours[frozenset(corners(rs, q, 4))] = q[4]
        for t in rs.triangles:
            ours[frozenset(corners(rs, t, 3))] = t[3]
        for q in rp.quads:
            k = frozenset(corners(rp, q, 4))
            if k in ours:
                votes.setdefault(q[4], Counter())[ours[k]] += 1
        for t in rp.triangles:
            k = frozenset(corners(rp, t, 3))
            if k in ours:
                votes.setdefault(t[3], Counter())[ours[k]] += 1
    return {p: c.most_common(1)[0][0] for p, c in votes.items()}


def box_map(sat, psx):
    """PlayStation box -> the Saturn's: the same boxes in the same order matched, then among the rest the same box,
    then the one it covers most of; a PlayStation box with none is added after the Saturn's last."""
    a, b = [x[:5] for x in sat.boxes], [x[:5] for x in psx.boxes]
    out, rest_s, rest_p = {}, [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            out.update({j1 + k: i1 + k for k in range(i2 - i1)})
        else:
            rest_s += range(i1, i2)
            rest_p += range(j1, j2)

    def shared(i, j):
        (z0, z1, x0, x1, f), (w0, w1, v0, v1, g) = a[i], b[j]
        area = max(0, min(z1, w1) - max(z0, w0)) * max(0, min(x1, v1) - max(x0, v0))
        return (a[i] == b[j], area, f == g)
    for j in sorted(rest_p, key=lambda j: -max((shared(i, j) for i in rest_s), default=(False, 0, False))[1]):
        best = max(rest_s, key=lambda i: shared(i, j), default=None)
        if best is not None and shared(best, j)[1] > 0:
            out[j] = best
            rest_s.remove(best)
    added = len(sat.boxes)
    for j in sorted(set(range(len(b))) - set(out)):
        out[j] = added
        added += 1
    return out


def overlap_list(lvl, box):
    at, out = box[5] & 0x3FFF, []
    while at < len(lvl.overlaps):
        out.append(lvl.overlaps[at] & 0x7FFF)
        if lvl.overlaps[at] & 0x8000:
            break
        at += 1
    return out


def box_lines(sat, psx):
    """The PlayStation's pathfinding where it differs: boxes, their overlap lists, the sectors' boxes and the zones,
    in the Saturn's numbers. A Saturn box no PlayStation box maps to is left unused."""
    m = box_map(sat, psx)
    back = {i: j for j, i in m.items()}
    count = max(len(sat.boxes), max(m.values()) + 1)
    lines = []
    for i in range(count):
        if i not in back:
            continue
        j = back[i]
        if i >= len(sat.boxes) or sat.boxes[i][:5] != psx.boxes[j][:5]:
            lines.append("box %d %d %d %d %d %d" % (i, *psx.boxes[j][:5]))
    for i in range(count):
        if i not in back:
            continue
        j = back[i]
        theirs, flags = [m[k] for k in overlap_list(psx, psx.boxes[j])], psx.boxes[j][5] & 0xC000
        if i >= len(sat.boxes) or sorted(theirs) != sorted(overlap_list(sat, sat.boxes[i])) or \
                flags != sat.boxes[i][5] & 0xC000:
            lines.append(f"overlaps {i} {flags:#x} " + " ".join(str(k) for k in theirs))
    for room, (rs, rp) in enumerate(zip(sat.rooms, psx.rooms)):
        if len(rs.sectors) != len(rp.sectors):
            continue
        for k, (s, p) in enumerate(zip(rs.sectors, rp.sectors)):
            want = 0xFFFF if p[1] == 0xFFFF else m[p[1]]
            if s[1] != want:
                lines.append(f"sectorbox {room} {k // rs.z_sectors} {k % rs.z_sectors} {want}")
    # zones are names for the sets of boxes a creature can walk between: each of the PlayStation's sets takes
    # the Saturn name most of its boxes have, or a new one (0xFFFF, a box missing from that flip, stays itself)
    for (tag, flipped), zs in sat.zones.items():
        zp = psx.zones[(tag, flipped)]
        sets = {}
        for j, z in enumerate(zp):
            sets.setdefault(z, []).append(m[j])
        names, used = {0xFFFF: 0xFFFF}, {0xFFFF}
        for z, boxes in sorted(sets.items(), key=lambda e: -len(e[1])):
            if z == 0xFFFF:
                continue
            old = Counter(zs[i] for i in boxes if i < len(zs)).most_common()
            name = next((n for n, _ in old if n not in used), None)
            if name is None:
                name = max(n for n in list(zs) + list(used) if n != 0xFFFF) + 1
            names[z] = name
            used.add(name)
        for j, z in enumerate(zp):
            i = m[j]
            if i >= len(zs) or zs[i] != names[z]:
                lines.append(f"zone {tag} {int(flipped)} {i} {names[z]}")
    return lines


def replaced_texture(sat, psx, rs, face, gone):
    """The Saturn texture of the face a PlayStation face takes the place of: a face the PlayStation lacks, in the
    same plane, sharing area with it, whose texture is the same size as the PlayStation's (none: None)."""
    cs, t = face
    pts = np.array(cs, dtype=np.float64)
    normal = np.cross(pts[1] - pts[0], pts[2] - pts[0])
    normal /= np.linalg.norm(normal)
    x0, y0, x1, y1 = trpsx.texture_rect(psx.object_textures[t])
    for f in gone:
        n = 4 if len(f) == 6 else 3
        q = np.array(corners(rs, f, n), dtype=np.float64)
        if np.abs((q - pts[0]) @ normal).max() > 1 or np.dot(np.cross(q[1] - q[0], q[2] - q[0]), normal) <= 0:
            continue
        lo, hi = np.maximum(q.min(axis=0), pts.min(axis=0)), np.minimum(q.max(axis=0), pts.max(axis=0))
        if (np.sort(hi - lo)[1:] <= 0).any():
            continue
        st = sat.room_textures[f[n]]
        if (st["w"] * 2, st["h"] * 2) == (x1 - x0, y1 - y0):
            return f[n]
    return None


def at(c):
    return ":".join(str(v) for v in c)


def level_lines(sat, psx, take):
    lines = []
    # items: the PlayStation's numbers to the Saturn's, the added ones after the Saturn's last
    a, b = [item_key(i) for i in sat.items], [item_key(i) for i in psx.items]
    items = {}
    for blk in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            items[blk.b + k] = blk.a + k
    for n, p in enumerate(take.get("items", ())):
        if p in items:
            raise ValueError(f"{sat.name}: PlayStation item {p} is the Saturn's {items[p]}")
        items[p] = len(sat.items) + n

    for room, x, z in take.get("sectors", ()):
        rs, rp = sat.rooms[room], psx.rooms[room]
        if (rs.x_sectors, rs.z_sectors) != (rp.x_sectors, rp.z_sectors):
            raise ValueError(f"{sat.name} room {room}: the sector grids differ")
        s, p = rs.sectors[x * rs.z_sectors + z], rp.sectors[x * rp.z_sectors + z]
        ours, theirs = sector_words(sat.floors, s[0]), renumber(sector_words(psx.floor, p[0]), items)
        if ours != theirs:
            lines.append(f"floor {room} {x} {z} " + " ".join(f"{w:04x}" for w in theirs))
        if (s[3], s[5]) != (p[3], p[5]):
            lines.append(f"heights {room} {x} {z} {p[3]} {p[5]}")
        if (s[2], s[4]) != (p[2], p[4]):
            lines.append(f"links {room} {x} {z} {p[2]} {p[4]}")

    tex = texture_map(sat, psx) if take.get("rooms") else {}
    for room in take.get("rooms", ()):
        rs, rp = sat.rooms[room], psx.rooms[room]
        see = {q[4]: q[5] for q in rs.quads}
        ours = {frozenset(corners(rs, f, len(f) - 2 if len(f) == 6 else 3)): f
                for f in rs.quads + [(*t, None) for t in rs.triangles]}
        theirs = {}
        for q in rp.quads:
            theirs[frozenset(corners(rp, q, 4))] = (corners(rp, q, 4), q[4])
        for t in rp.triangles:
            theirs[frozenset(corners(rp, t, 3))] = (corners(rp, t, 3), t[3])
        for k, f in ours.items():
            if k not in theirs:
                n = 4 if len(f) == 6 else 3
                lines.append(f"drop {room} " + " ".join(at(c) for c in corners(rs, f, n)))
        for k, (cs, t) in theirs.items():
            if k not in ours:
                mine = tex.get(t)
                if mine is None:    # no face shares its corners anywhere: the texture of the face it replaces
                    mine = replaced_texture(sat, psx, rs, (cs, t), [f for k, f in ours.items() if k not in theirs])
                if mine is None:
                    raise ValueError(f"{sat.name} room {room}: PlayStation texture {t} has no Saturn match")
                lines.append(f"face {room} {mine}{' see' if see.get(mine) else ''} " + " ".join(at(c) for c in cs))

        for to, _normal, cs in rs.portals:
            theirs_to = [q[2] for q in rp.portals if q[0] == to]
            here = [(rs.x + x, y, rs.z + z) for x, y, z in cs]
            there = [[(rp.x + x, y, rp.z + z) for x, y, z in q] for q in theirs_to]
            # corners a unit off are the same opening's
            if any(max(abs(a - b) for c, d in zip(sorted(here), sorted(q)) for a, b in zip(c, d)) <= 1 for q in there):
                continue
            if len(there) != 1 or sum(q[0] == to for q in rs.portals) != 1:
                raise ValueError(f"{sat.name} room {room}: its openings to room {to} differ, and there are several")
            lines.append(f"portal {room} {to} " + " ".join(at(c) for c in there[0]))

    if take.get("boxes"):
        lines += box_lines(sat, psx)

    for p in take.get("items", ()):
        it = psx.items[p]
        lines.append(f"item {it['type']} {it['room']} {it['x']} {it['y']} {it['z']} {it['rotation']} "
                     f"{it['intensity']} {it['flags']:#x}")
    for p in take.get("flags", ()):
        lines.append(f"flags {items[p]} {psx.items[p]['flags']:#x}")
    for s in take.get("hide", ()):
        lines.append(f"flags {s} {sat.items[s]['flags'] | 0x100:#x}")
    for seq, donor in take.get("sprites", ()):
        if any(q[0] == seq for q in sat.sprite_sequences):
            raise ValueError(f"{sat.name}: sprite sequence {seq} is there already")
        lines.append(f"sprites {seq} {donor}")
    gone = take.get("unplaced", {})
    for kind, have, theirs, used in (
            ("model", {m["type"] for m in sat.models}, {m["type"] for m in psx.models}, {it["type"] for it in sat.items}),
            ("static", {m["id"] for m in sat.static_meshes}, {m["id"] for m in psx.static_meshes},
             {m["mesh_id"] for room in sat.rooms for m in room.static_meshes})):
        for n in gone.get(kind, ()):
            if n not in have or n in theirs or n in used:
                raise ValueError(f"{sat.name}: {kind} {n} isn't one the Saturn's level has, the PlayStation's lacks "
                                 f"and nothing places")
            lines.append(f"unplaced {kind} {n}")
    return lines


# Lara's animations taken from the PlayStation's, by her model's own numbers: 159, the handstand's climb out
# (issues 40, 410), the same in every level of each console; the Saturn's (never played by retail Saturn) runs 15
# frames longer from keyframe 21 on and moves her 111 to the side as it ends. The PC's is the PlayStation's.
LARA_ANIMS = [(0, 159)]
LARA_LEVELS = ["GYM", "LEVEL1", "LEVEL2", "LEVEL3A", "LEVEL3B", "LEVEL4", "LEVEL5", "LEVEL6", "LEVEL7A", "LEVEL7B",
               "LEVEL8A", "LEVEL8B", "LEVEL8C", "LEVEL10A", "LEVEL10B", "LEVEL10C"]
ARGS = {1: 3, 2: 2, 5: 2, 6: 2}     # an animation command's arguments by its op


def anim_of(lvl, t, n):
    # the model's animation n, and its first animation's number
    m = next(m for m in lvl.models if m["type"] == t)
    return lvl.anims[m["anim"] + n], m["anim"]


def anim_cmds(lvl, a):
    out, k = [], a["commands_start"]
    for _ in range(a["commands_count"]):
        op = lvl.commands[k]
        out.append((op,) + tuple(lvl.commands[k + 1:k + 1 + ARGS.get(op, 0)]))
        k += 1 + ARGS.get(op, 0)
    return out


def keyframes(lvl, a, saturn):
    """The animation's keyframes, each its words in the Saturn's order (each joint's two rotation words the
    other way round from the PlayStation's and the PC's)."""
    out = []
    at = a["frame_offset"] // 2
    for _ in range((a["frame_end"] - a["frame_begin"]) // a["frame_rate"] + 1):
        n = lvl.frames[at + 9]
        words = list(lvl.frames[at:at + 10 + 2 * n])
        if not saturn:
            for j in range(n):
                words[10 + 2 * j], words[11 + 2 * j] = words[11 + 2 * j], words[10 + 2 * j]
        out.append(words)
        at += 10 + 2 * n
    return out


def lara_lines(data_dir, psx_dir):
    lines = []
    for t, n in LARA_ANIMS:
        seen_sat, seen_psx = set(), set()
        for name in LARA_LEVELS:
            sat, psx = trsat.load(data_dir, name), trpsx.load(psx_dir, name)
            (a, sa), (b, pa) = anim_of(sat, t, n), anim_of(psx, t, n)
            seen_sat.add(repr((a["frame_begin"], a["frame_end"], anim_cmds(sat, a), keyframes(sat, a, True))))
            seen_psx.add(repr((b["frame_begin"], b["frame_end"], anim_cmds(psx, b), keyframes(psx, b, False))))
        if len(seen_sat) != 1 or len(seen_psx) != 1:
            raise ValueError(f"object {t} animation {n} differs between the levels of a console")
        keep = ("frame_begin", "frame_rate", "next_frame", "states_count", "speed", "accel")
        if any(a[k] != b[k] for k in keep) or a["next_anim"] - sa != b["next_anim"] - pa:
            raise ValueError(f"object {t} animation {n}: more than its end, commands and keyframes differ")
        ours, theirs = keyframes(sat, a, True), keyframes(psx, b, False)
        if len(theirs) > len(ours):
            raise ValueError(f"object {t} animation {n}: the PlayStation's has more keyframes than room")
        lines.append(f"anim {t} {n} {a['frame_begin']} {a['frame_end']} {b['frame_end']}")
        lines.append(f"commands {t} {n} " + " ".join(":".join(str(v) for v in c) for c in anim_cmds(psx, b)))
        for k, (x, y) in enumerate(zip(ours, theirs)):
            if x != y:
                lines.append(f"keyframe {t} {n} {k} " + " ".join(f"{w:04x}" for w in y))
    return lines


def write(path, text):
    # left alone when it says the same, so make repacks only the levels whose file changed
    same = os.path.exists(path) and open(path, encoding="utf-8", newline="").read() == text
    if not same:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return same


def main():
    data_dir, psx_dir = sys.argv[1:3]
    out_dir = os.path.join(ROOT, "saturn", "ps1_gaps")
    os.makedirs(out_dir, exist_ok=True)
    lines = lara_lines(data_dir, psx_dir)
    path = os.path.join(out_dir, "LARA.txt")
    same = write(path, "# Lara's animations: the PlayStation's where they differ and the user chose them (written by "
                       "tools/ps1gaps.py, whose LARA_ANIMS says what each is)\n" + "".join(x + "\n" for x in lines))
    print(f"LARA: {len(lines)} lines -> {os.path.relpath(path, ROOT)}{' (unchanged)' if same else ''}")
    for name, take in TAKE.items():
        sat, psx = trsat.load(data_dir, name), trpsx.load(psx_dir, name)
        lines = level_lines(sat, psx, take)
        path = os.path.join(out_dir, name + ".txt")
        text = (f"# {name}: the PlayStation's level where it differs and the user chose it (written by "
                f"tools/ps1gaps.py, whose TAKE says what each line is for)\n" + "".join(line + "\n" for line in lines))
        same = write(path, text)
        print(f"{name}: {len(lines)} changes -> {os.path.relpath(path, ROOT)}{' (unchanged)' if same else ''}")


if __name__ == "__main__":
    main()
