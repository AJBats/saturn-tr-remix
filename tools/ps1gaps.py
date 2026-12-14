"""Writes saturn/ps1_gaps/<LEVEL>.txt: the places where the PlayStation's level differs from the Saturn's and
the user chose the PlayStation's (OPEN_ISSUES.md 402-408; the PC's level files have them too). The packer
(tools/pack_level.py ps1_gaps) reads those files, so a build from the Saturn disc alone plays the same.

    python -I tools/ps1gaps.py <Saturn DATA dir> <PSXDATA dir>

What each file holds, one change a line, the Saturn level's own numbers:
    floor ROOM X Z [WORD...]        the sector's floor data in place of its own (none: no floor data)
    heights ROOM X Z FLOOR CEILING  the sector's floor and ceiling, in clicks of 256
    item TYPE ROOM X Y Z YAW LIGHT FLAGS   an item added after the level's last, so no trigger's number moves
    flags ITEM HEX                  an item's flags
    drop ROOM X:Y:Z ...             the room's face with these corners (world units) taken out
    face ROOM TEXTURE [see] X:Y:Z ...   a face added; a corner the room lacks is made, with its nearest's light
"""
import difflib
import os
import sys
from collections import Counter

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
        ],
        rooms=[45],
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
        sectors=[(83, x, z) for x in range(2, 10) for z in range(1, 8) if not (x >= 8 and z >= 5)],
        items=[48],             # 402: a save crystal in room 41
        hide=[28],              # 402: the keyhole by Lara's start that nothing uses (a key put in it is lost)
    ),
    "LEVEL8C": dict(    # Sanctuary of the Scion
        sectors=[(44, 1, 1)],   # 407: the Scarab's gate, centaur and mutants go when she picks it up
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
        ],
        flags=[37],         # 406: the Uzis lie in the start room from the first, not hidden till the lights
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
        if (s[2], s[4]) != (p[2], p[4]):     # the box stays the Saturn's (the PlayStation's are numbered apart)
            raise ValueError(f"{sat.name} room {room} {x},{z}: the rooms above or below differ, not taken")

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
                if t not in tex:
                    raise ValueError(f"{sat.name} room {room}: PlayStation texture {t} has no Saturn match")
                mine = tex[t]
                lines.append(f"face {room} {mine}{' see' if see.get(mine) else ''} " + " ".join(at(c) for c in cs))

    for p in take.get("items", ()):
        it = psx.items[p]
        lines.append(f"item {it['type']} {it['room']} {it['x']} {it['y']} {it['z']} {it['rotation']} "
                     f"{it['intensity']} {it['flags']:#x}")
    for p in take.get("flags", ()):
        lines.append(f"flags {items[p]} {psx.items[p]['flags']:#x}")
    for s in take.get("hide", ()):
        lines.append(f"flags {s} {sat.items[s]['flags'] | 0x100:#x}")
    return lines


def main():
    data_dir, psx_dir = sys.argv[1:3]
    out_dir = os.path.join(ROOT, "saturn", "ps1_gaps")
    os.makedirs(out_dir, exist_ok=True)
    for name, take in TAKE.items():
        sat, psx = trsat.load(data_dir, name), trpsx.load(psx_dir, name)
        lines = level_lines(sat, psx, take)
        path = os.path.join(out_dir, name + ".txt")
        text = (f"# {name}: the PlayStation's level where it differs and the user chose it (written by "
                f"tools/ps1gaps.py, whose TAKE says what each line is for)\n" + "".join(line + "\n" for line in lines))
        # left alone when it says the same, so make repacks only the levels whose file changed
        same = os.path.exists(path) and open(path, encoding="utf-8", newline="").read() == text
        if not same:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        print(f"{name}: {len(lines)} changes -> {os.path.relpath(path, ROOT)}{' (unchanged)' if same else ''}")


if __name__ == "__main__":
    main()
