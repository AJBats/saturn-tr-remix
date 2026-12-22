"""Lists of the faces that can show from a box: for a camera that stays in one small room and looks into a large
hall behind something that hides most of it. What no camera in the box can see is never drawn from there
(renderer/types.h ViewFaces, rooms.cpp jobsMake); from anywhere else the rooms are drawn whole.

    python -I tools/viewfaces.py make LEVEL     writes saturn/view_faces/LEVEL.txt's faces from its box and rooms
                                                (gcc in WSL makes tools/viewfaces.c, into build/viewfaces)
    pack_level.py                               packs that file's lists with the level

The file: "box x0 x1 y0 y1 z0 z1" in world units, "rooms N ..." those that can show from it, and what make wrote:
a line a room, its faces' checksum (the packer stops if they have changed since: make it again), and the quads and
the triangles left out, in the room's order.

A face is left out only if it shows in no camera of a grid over the box and as many again anywhere in it, looking
all round, over both states of a flip map. Only the listed rooms' own faces hide others: a door, a trapdoor or a
see-through face never does.
"""
import os
import random
import re
import struct
import subprocess
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEAD = 28           # types.h ViewFaces to its rooms
ENTRY = 28          # ViewRoom
STEP = 256          # the grid's


def path(name):
    return os.path.join(ROOT, "saturn", "view_faces", name + ".txt")


def corners(room, face, n):
    return [(room.x + room.vertices[v][0], room.vertices[v][1], room.z + room.vertices[v][2]) for v in face[:n]]


def checksum(room):
    faces = [corners(room, q, 4) + [bool(q[5])] for q in room.quads] + [corners(room, t, 3) for t in room.triangles]
    return zlib.crc32(repr(faces).encode())


def read(name):
    """(box, rooms, {room: (checksum, quads, triangles left out)}) or None."""
    if not os.path.exists(path(name)):
        return None
    box, rooms, left = None, None, {}
    for line in open(path(name), encoding="utf-8"):
        words = line.split("#")[0].split()
        if not words:
            continue
        if words[0] == "box":
            box = [int(w) for w in words[1:]]
        elif words[0] == "rooms":
            rooms = [int(w) for w in words[1:]]
        else:
            m = re.match(r"room (\d+) ([0-9a-f]{8}) quads([ \d]*) triangles([ \d]*)$", " ".join(words))
            if not m:
                raise ValueError(f"{path(name)}: {line.strip()}")
            left[int(m[1])] = int(m[2], 16), [int(w) for w in m[3].split()], [int(w) for w in m[4].split()]
    if not box or len(box) != 6 or not rooms:
        raise ValueError(f"{path(name)}: no box or no rooms")
    return box, rooms, left


def write(lvl, out):
    """The level's lists after its rooms (each room.packed by write_rooms); where they lie, 0 for none."""
    spec = read(lvl.name)
    if not spec or os.environ.get("VIEW_FACES") == "0":     # a test's: packed without
        return 0
    box, _, left = spec
    base = out.align4()
    out.pack("6iI", *box[0::2], *box[1::2], len(left))
    assert out.pos() == base + HEAD
    out.raw(bytes(ENTRY * len(left)))
    entries = []
    for index, (check, no_quads, no_triangles) in sorted(left.items()):
        room = lvl.rooms[index]
        if checksum(room) != check:
            raise ValueError(f"{lvl.name} room {index}: its faces have changed since saturn/view_faces/{lvl.name}.txt "
                             f"was made: python -I tools/viewfaces.py make {lvl.name}")
        quads, ordered, facing, triangles = room.packed
        gone = {id(room.quads[i]) for i in no_quads}
        keep = [i for i, q in enumerate(ordered) if id(q) not in gone]
        if len(keep) != len(ordered) - len(no_quads):
            raise ValueError(f"{lvl.name} room {index}: a quad to leave out isn't in its list")
        runs, first = [], 0
        for n in facing:
            runs.append(sum(first <= i < first + n for i in keep))
            first += n
        at = out.pos() - base
        for i in keep:
            out.raw(out.b[quads + 12 * i:quads + 12 * i + 12])
        at_triangles = out.pos() - base
        some = [i for i in range(len(room.triangles)) if i not in set(no_triangles)]
        for i in some:
            out.raw(out.b[triangles + 12 * i:triangles + 12 * i + 12])
        entries.append(struct.pack(">2H2I2H6H", index, 0xFFFF, at, at_triangles, len(keep), len(some), *runs))
    out.b[base + HEAD:base + HEAD + ENTRY * len(left)] = b"".join(entries)
    print(f"{lvl.name}: {len(left)} rooms' faces that show from {box}: {out.pos() - base} bytes")
    return base


def make(name):
    import numpy as np
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import pack_level

    class Ready(Exception):
        pass

    def ready(lvl, *_):
        raise Ready(lvl)
    # the level as the packer has it, its cuts and splits made
    pack_level.Packer = ready
    disc, psx = (os.path.join(os.environ.get("ER", os.path.join(ROOT, "external_resources")), *p)
                 for p in (("disc", "files", "DATA"), ("ps1", "files", "files", "PSXDATA")))
    sys.argv = ["pack_level.py", disc, name, "-", psx]
    os.environ.update(FINE_LIGHT="1", FINE_STEPS="4", PS1_PALETTE="1", PS1_LIGHTING="1")
    try:
        pack_level.main()
    except Ready as e:
        lvl = e.args[0]
    box, rooms, _ = read(name)
    out = os.path.join(ROOT, "build", "viewfaces")
    os.makedirs(out, exist_ok=True)
    here = os.getcwd()
    os.chdir(out)
    with open(os.path.join(ROOT, "tools", "viewfaces.c")) as f, open("viewfaces.c", "w", newline="\n") as g:
        g.write(f.read())
    subprocess.run(["wsl", "--", "gcc", "-O3", "-march=native", "-w", "-o", "viewfaces", "viewfaces.c", "-lm"], check=True)

    x0, x1, y0, y1, z0, z1 = box
    axes = [np.linspace(a + 1, b - 1, (b - a) // STEP + 1) for a, b in ((x0, x1), (y0, y1), (z0, z1))]
    cameras = [(x, y, z) for x in axes[0] for y in axes[1] for z in axes[2]]
    rng = random.Random(1)
    cameras += [(rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(z0, z1)) for _ in cameras]
    pair = lambda r: lvl.rooms[r].alternate if 0 <= lvl.rooms[r].alternate < 255 else None     # noqa: E731
    swapped = [pair(r) if pair(r) is not None else r for r in rooms]
    shown = {}
    parts = 8
    for state, present in enumerate([rooms] + [swapped] * (swapped != rooms)):
        faces, ids = [], []
        for r in present:
            room = lvl.rooms[r]
            for kind, some, n in (("quads", room.quads, 4), ("triangles", room.triangles, 3)):
                for i, q in enumerate(some):
                    p = np.array(corners(room, q, n), float)
                    normal = np.cross(p[1] - p[0], p[2] - p[0])
                    if n == 4 and not normal.any():
                        normal = np.cross(p[2] - p[0], p[3] - p[0])
                    solid = not (n == 4 and q[5])
                    faces.append(struct.pack("<ii", n, solid) + np.vstack([p] + [p[:1]] * (4 - n)).astype("<f4").tobytes() +
                                 normal.astype("<f4").tobytes())
                    ids.append((r, kind, i))
        with open(f"faces{state}.bin", "wb") as f:
            f.write(struct.pack("<i", len(faces)) + b"".join(faces))
        runs = []
        for k in range(parts):
            c = np.array(cameras[k::parts], "<f4")
            with open(f"cameras{k}.bin", "wb") as f:
                f.write(struct.pack("<i", len(c)) + c.tobytes())
            runs.append(subprocess.Popen(["wsl", "--", "./viewfaces", f"faces{state}.bin", f"cameras{k}.bin", f"out{state}_{k}.bin"]))
        if any(p.wait() for p in runs):
            sys.exit("viewfaces.c failed")
        most = np.max([np.fromfile(f"out{state}_{k}.bin", "<i4")[:len(faces)] for k in range(parts)], axis=0)
        for face, n in zip(ids, most):
            shown[face] = max(shown.get(face, 0), int(n))
    os.chdir(here)

    with open(path(name), encoding="utf-8") as f:
        kept = [line for line in f if not line.startswith("room ")]
    with open(path(name), "w", encoding="utf-8", newline="\n") as f:
        f.writelines(kept)
        for r in sorted({face[0] for face in shown}):
            room = lvl.rooms[r]
            no = {k: [i for i in range(len(getattr(room, k))) if not shown[(r, k, i)]] for k in ("quads", "triangles")}
            count = len(room.quads) + len(room.triangles)
            gone = len(no["quads"]) + len(no["triangles"])
            print(f"room {r}: {gone} of {count} faces never show")
            if gone >= 8:       # fewer aren't worth a list
                f.write(f"room {r} {checksum(room):08x} quads {' '.join(map(str, no['quads']))} "
                        f"triangles {' '.join(map(str, no['triangles']))}\n")
    print(f"{len(cameras)} cameras; {path(name)}")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "make":
        sys.exit(__doc__)
    make(sys.argv[2])
