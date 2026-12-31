"""Fits saturn/face_depths/<cutscene>.txt: how much farther or nearer than its middle each face of a cutscene's actors
is best sorted (renderer/blocks.cpp facesMeshExact, tools/facepack.py read_face_depths).

    facedepths.py capture BUILD NAME FROM TO EVERY [--jobs 3]
    facedepths.py fit CUTn NAME[,NAME..] [--jobs 4]
    facedepths.py score NAME[,NAME..] [--jobs 4]

BUILD is a disc in build/BUILD made with DEPTH_STUDY=1 START_LEVEL=LVL_TR1_CUT_n START_LIGHTING=1
STREAM=36864,4096,30: it keeps each command's depths, and an actor's face its number in the command's last word.
capture takes its frames at vertical blanks FROM, FROM + EVERY .. TO (the scene starts at some 1450), in Mednafens of
their own, to build/depthstudy/NAME. fit writes the table from frames of a disc sorted without one or with an older one.
A pixel is off where the picture's colour isn't that of the nearest face there; score counts the actors' a frame, and
those newly off since the frame before, which is what flickers.

TRS_MAIN: the checkout with the toolchain, the VDP1 library and the discs, if not this one.
"""
import argparse
import bisect
import collections
import contextlib
import ctypes
import glob
import importlib.util
import io
import os
import re
import struct
import subprocess
import sys
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + "/tools", ROOT + "/tools/crunch"]
import numpy as np

import depthstudy as ds

MAIN = os.environ.get("TRS_MAIN", ROOT)
ds.NM = MAIN + "/toolchain/gcc-14.2.0/sh2eb-elf/bin/sh2eb-elf-nm.exe"
ds.VDP1LIB = MAIN + "/build/stepwise/vdp1lib.dll"
ds.DATA = MAIN + "/external_resources/disc/files/DATA"
W, H = ds.W, ds.H
ACTORS = "CUT_"
LAST_CAMERA_FRAME = 152     # in _playersExtra: how far the cutscene's camera is
FACE_SHIFT = 5              # facesMeshExact's face number, from 1, in the command's last word
OFF_COLOUR = 6              # colour steps, the three channels together
LAYERS = 24
STEPS = (-96, -64, -48, -32, -24, -16, -12, -8, -4, 0, 4, 8, 12, 16, 24, 32, 48, 64, 96)
STEP_PRICE = .02 / 40       # a pixel's worth a frame, for each unit of depth: no offset without a gain


def capture_module():
    spec = importlib.util.spec_from_file_location("capture", ROOT + "/tools/capture.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["capture"] = module
    spec.loader.exec_module(module)
    return module


def capture(build, name, frames, tag):
    cap = capture_module()
    out = f"{ds.OUT}/{name}"
    os.makedirs(out, exist_ok=True)
    elf = f"{ROOT}/build/{build}/0MAIN.elf"
    syms, ids = ds.symbols(elf), ds.level_ids()
    camera = cap.symbol(cap.symbols(elf), "_playersExtra") + LAST_CAMERA_FRAME
    m = cap.Mednafen(f"{ROOT}/build/{build}/disc/tomb.cue", f"fd{name}{tag}", fast=True, life=1200)
    try:
        m.send("deterministic", "deterministic", 10)
        for f in frames:
            m.send(f"run_to_frame {f}", "done run_to_frame", 600)
            try:
                m.send(f"breakpoint {syms['render::frameUpload()']:08X}", "ok breakpoint", 10)
                m.send("run", "break pc=", 20)
                kept = dict(depth=np.frombuffer(m.read(syms["render::gDepthStudy"], ds.MAX_CMDS * 16), ">u4"),
                            marks=np.frombuffer(m.read(syms["render::gStepMarks"], ds.STEP_MARKS * 16), ">u4"),
                            heads=np.frombuffer(m.read(syms["render::gStepHead"], 8), ">u4"),
                            level=ids[m.word(syms["gLevelID"])], cam=m.word(camera), cmds_at=syms["render::gFrameCmds"])
                store = m.word(syms["gMeshStore"])
                header = struct.unpack(">8I", m.read(store, 32))
                kept["index"] = np.frombuffer(m.read(store + header[4], header[1] * 2), ">u2")
                m.send("breakpoint_clear", "breakpoint", 10)
                m.send(f"breakpoint {ds.symbol(syms, 'plotStart'):08X}", "ok breakpoint", 10)
                m.send("run", "break pc=", 20)
                kept["vram"] = np.frombuffer(m.read(0x25C00000, 0x80000), np.uint8)
            except SystemExit:
                print(f, "no frame", flush=True)
                continue
            finally:
                m.send("breakpoint_clear", "breakpoint", 10)
            np.savez_compressed(f"{out}/{f:07d}.npz", **kept)
            print(f, kept["level"], "camera", kept["cam"], flush=True)
    finally:
        m.quit()


vdp1 = None


def read(path):
    """A frame's actors' faces, in the order drawn: which (mesh record, face number), sorting depth (its middle), pixels,
    and which of those would be off."""
    global vdp1
    if vdp1 is None:
        vdp1 = ds.Vdp1(dll=ds.VDP1LIB)
    c = np.load(path)
    faces = ds.faces_of(c, vdp1)
    skip = np.zeros(W * H, bool)
    for f in faces:
        if f["z"] is None and f["kind"] == "unknown" and f["name"] != "the frame":
            skip[f["px"]] = True
    vram = c["vram"]

    # each command's own colours, drawn alone
    vdp1.load_vram(vram.tobytes())
    vdp1.reset()
    fb, ret, address, colours = vdp1.fb, ctypes.c_int32(-1), 0, {}
    while address >= 0:
        w = int(vdp1.vram[address])
        if w & 0x8000:
            break
        fb[:] = 0
        address, cost = vdp1.step(address, ret)
        if not w & 0x4000 and (w & 15) < 8:
            colours[(cost.addr * 8 - ds.VRAM_FRAME_CMDS) // ds.COMMAND_BYTES] = fb[:H, :W].copy().ravel()

    # which mesh drew which commands
    base = int(c["cmds_at"]) & 0x07FFFFFF
    marks, head = c["marks"].reshape(2, ds.STEP_MARKS, 2)[1], int(c["heads"][1])
    first, mesh, above = [], [], 1 << 30
    for j in range(head - 1, max(head - ds.STEP_MARKS, -1), -1):
        command, who = (int(x) for x in marks[j % ds.STEP_MARKS])
        slot = ((command & 0x07FFFFFF) - base) // ds.COMMAND_BYTES
        if not 0 <= slot <= above:
            break
        first.insert(0, slot)
        mesh.insert(0, who & 0xFFFF)
        above = slot

    solid = [i for i, f in enumerate(faces) if f["z"] is not None]
    actors = [i for i in solid if faces[i]["kind"] == "object" and re.search(ACTORS, faces[i]["name"])]
    near, who = np.full(W * H, np.inf), np.full(W * H, -1)
    for i in solid:
        f = faces[i]
        z = (f["z"] + f["zfar"]) / 2
        nearer = z < near[f["px"]]
        near[f["px"][nearer]] = z[nearer]
        who[f["px"][nearer]] = i
    rgb = {i: np.stack([colours[faces[i]["slot"]][faces[i]["px"]].astype(np.int32) >> s & 31 for s in (0, 5, 10)], 1)
           for i in solid}
    right = np.zeros((W * H, 3), np.int32)
    for i in solid:
        mine = who[faces[i]["px"]] == i
        right[faces[i]["px"][mine]] = rgb[i][mine]
    of_actor = np.zeros(len(faces) + 1, bool)
    of_actor[actors] = True

    ids, bad = [], []
    for i in actors:
        px, slot = faces[i]["px"], faces[i]["slot"]
        last = ds.VRAM_FRAME_CMDS + slot * ds.COMMAND_BYTES + 30
        ids.append((mesh[bisect.bisect_right(first, slot) - 1], (int(vram[last]) << 8 | int(vram[last + 1])) >> FACE_SHIFT))
        bad.append((np.abs(rgb[i] - right[px]).sum(1) >= OFF_COLOUR) & of_actor[who[px]] & ~skip[px])
    return dict(level=str(c["level"]), ids=ids, z=np.array([sum(faces[i]["zs"]) / 4 for i in actors]),
                px=[faces[i]["px"] for i in actors], bad=bad)


def off(frame, by=None):
    """The pixels off as drawn, or sorted by the middle and these offsets."""
    order = range(len(frame["ids"]))
    if by is not None:
        order = np.argsort(-(frame["z"] + np.array([by.get(i, 0) for i in frame["ids"]])), kind="stable")
    out = np.zeros(W * H, bool)
    for i in order:
        out[frame["px"][i]] = frame["bad"][i]
    return out


def score(frames, by=None):
    pictures = [off(f, by) for f in frames]
    around = [np.logical_or.reduce([np.roll(p, s) for s in (0, 1, -1, W, -W, W + 1, W - 1, 1 - W, -1 - W)]) for p in pictures]
    return (f"{np.mean([p.sum() for p in pictures]):6.1f} pixels off a frame, "
            f"{np.mean([(b & ~a).sum() for a, b in zip(around, pictures[1:])] or [0]):6.1f} newly")


def pairs(frame):
    """Which face drawn over which other puts how many pixels off that the other way round are right."""
    n = len(frame["px"])
    layer, wrong = np.full((W * H, LAYERS), -1, np.int32), np.zeros((W * H, LAYERS), bool)
    count = np.zeros(W * H, np.int32)
    for i in range(n):
        room = count[frame["px"][i]] < LAYERS
        px = frame["px"][i][room]
        layer[px, count[px]] = i
        wrong[px, count[px]] = frame["bad"][i][room]
        count[px] += 1
    cost = np.zeros((n, n), np.int32)
    several = count > 1
    layer, wrong = layer[several], wrong[several]
    for a in range(LAYERS):
        for b in range(LAYERS):
            if a != b:
                m = (layer[:, a] >= 0) & (layer[:, b] >= 0) & wrong[:, a] & ~wrong[:, b]
                np.add.at(cost, (layer[m, a], layer[m, b]), 1)
    i, j = np.nonzero(cost)
    return i, j, cost[i, j]


def fit(frames, rounds=6):
    """{(mesh record, face number): offset}: each face in turn given the step that puts the fewest pixels off."""
    number, parts = {}, []
    for f in frames:
        i, j, c = pairs(f)
        face = np.array([number.setdefault(x, len(number)) for x in f["ids"]], int)
        parts.append((face[i], face[j], f["z"][i] - f["z"][j], c))
    over, under, apart, cost = (np.concatenate(x) for x in zip(*parts))
    by = np.zeros(len(number))
    ways = [(np.flatnonzero(over == k), np.flatnonzero(under == k)) for k in range(len(number))]
    for _ in range(rounds):
        before = by.copy()
        for k, (up, down) in enumerate(ways):
            if len(up) + len(down):
                by[k] = min(STEPS, key=lambda s: cost[up][apart[up] + s < by[under[up]]].sum() +
                            cost[down][apart[down] + by[over[down]] < s].sum() + abs(s) * STEP_PRICE * len(frames))
        if (by == before).all():
            break
    return {face: int(by[k]) for face, k in number.items() if by[k]}


def mesh_names(level):
    """Each mesh record's key and its faces' corners, as facesMeshExact numbers them; None for a card."""
    import facepack
    import meshstore
    import pack_level
    found, build = [], meshstore.build

    def keep(meshes, *args, **kwargs):
        for mesh in meshes:
            mesh = bytes(mesh)
            count, lighting, cards = mesh[10], mesh[11], mesh[19]
            quads, triangles = struct.unpack_from(">hh", mesh, 12)
            at = facepack.MESH_HEADER + 6 * count
            at += {facepack.MESH_LIGHT_NORMALS: 4 * count, facepack.MESH_LIGHT_SHADES: (count + 1) & ~1}.get(lighting, 0)
            corners = [struct.unpack_from(">4B", mesh, at + 6 * k + 2) for k in range(quads)] + [None] * cards
            corners += [struct.unpack_from(">3B", mesh, at + 6 * (quads + k) + 2) for k in range(triangles)]
            found.append((facepack.mesh_key(mesh), corners))
        return build(meshes, *args, **kwargs)

    meshstore.build = keep
    argv, sys.argv = sys.argv, ["pack_level.py", ds.DATA, level, f"{ds.OUT}/{level}.PKD",
                                MAIN + "/external_resources/ps1/files/files/PSXDATA"]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            pack_level.main()
    finally:
        meshstore.build, sys.argv = build, argv
    return found


def write(level, by):
    names = mesh_names(level)
    shared = collections.Counter(key for key, _ in names)
    lines = [f"# python tools/facedepths.py fit {level}: read by tools/facepack.py read_face_depths"]
    for record in sorted({record for record, _ in by}):
        key, corners = names[record]
        if shared[key] > 1:
            print(f"mesh {record}: another has its vertices, left out")
            continue
        words = {".".join(map(str, corners[face - 1])): d for (r, face), d in sorted(by.items())
                 if r == record and face and corners[face - 1]}
        if words:
            lines.append(" ".join([key] + [f"{c}:{d}" for c, d in words.items()]))
    path = f"{ROOT}/saturn/face_depths/{level}.txt"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{path}: {len(lines) - 1} meshes, {sum(line.count(':') for line in lines[1:])} faces")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=("capture", "fit", "score"))
    p.add_argument("args", nargs="+")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--part", type=int, help=argparse.SUPPRESS)
    o = p.parse_args()
    if o.what == "capture":
        build, name, *span = o.args
        frames = list(range(*map(int, span)))
        if o.part is not None:
            return capture(build, name, frames[len(frames) * o.part // o.jobs:len(frames) * (o.part + 1) // o.jobs], o.part)
        runs = [subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), *sys.argv[1:], "--jobs", str(o.jobs),
                                  "--part", str(k)]) for k in range(o.jobs)]
        return sys.exit(max(r.wait() for r in runs))
    level = o.args.pop(0) if o.what == "fit" else None
    with Pool(o.jobs) as pool:
        sets = {n: pool.map(read, sorted(glob.glob(f"{ds.OUT}/{n}/*.npz")), chunksize=2) for n in o.args[0].split(",")}
    if level:   # the capture may run on into the level that follows
        number = level[3:]
        sets = {n: [f for f in frames if f["level"].endswith("CUT_" + number)] for n, frames in sets.items()}
        by = fit([f for frames in sets.values() for f in frames])
        write(level, by)
    for n, frames in sets.items():
        print(f"{n}, {len(frames)} frames: as drawn {score(frames)}")
        if level:
            print(f"    by the middle {score(frames, {})}; with the offsets {score(frames, by)}")


if __name__ == "__main__":
    main()
