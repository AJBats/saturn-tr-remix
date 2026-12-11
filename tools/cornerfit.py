"""Room corners' lights in quarters or eighths of a level (FINE_LIGHT=1, FINE_STEPS=4 or 8, OPEN_ISSUES 398): the PlayStation's own 8-bit
light, and round shadow edges moved so that a face drawn whole, its steps off falling evenly between its
corners as VDP1's gouraud does, lies nearest the PlayStation's picture, whose light falls evenly.

fit(lvl, psx, name) -> per room {(x, y, z, color16): light 0 .. 31 in steps of a level}, after pack_level.ps1_light.

FLAT_CAP=<levels> (the curve tool's option 3, off unless set): a corner the fit moves that is also a corner of a face
dark all over (every corner at light DARK or under, under ACROSS levels across) rises at most that far above where it
started, so the fit's brightening of a shadow edge doesn't light the flat dark face beside it.
"""
import collections
import os

import numpy as np
import pack_level
import planepack
from texart import texels_of

BASE = planepack.PS1_BASE
DARK, ACROSS = 4.5, 3       # a shadow face: a corner this dark, and this many levels across
SIDE = np.linspace(0, 1, 5)
U, V = [a.ravel() for a in np.meshgrid(SIDE, SIDE)]
WEIGHTS = np.array([(1 - U) * (1 - V), U * (1 - V), U * V, (1 - U) * V])
STEPS = np.arange(-18, 40.01, .25)
STEPS_A_LEVEL = int(os.environ.get("FINE_STEPS", "4"))
MOVES = np.array([0, -8, -4, -2, -1, 1, 2, 4, 8]) / 8 if STEPS_A_LEVEL == 8 else np.array([0, -4, -2, -1, 1, 2, 4]) / 4
FLAT_CAP = os.environ.get("FLAT_CAP")


def fit(lvl, psx, name):
    table = pack_level.TextureTable(lvl)
    table.ps1_art(psx)
    table.room_art()
    corner_of, light, faces = {}, [], []
    out = []
    for room in lvl.rooms:
        theirs = psx.rooms[room.index].vertices
        ids = []
        for i, v in enumerate(room.vertices):
            held = v[3] & 31
            fine = theirs[i][3] / 8 if i < len(theirs) and abs(theirs[i][3] / 8 - held) <= 1 else held
            key = (room.x + v[0], v[1], room.z + v[2], held, room.alternate >= 0)
            if key not in corner_of:
                corner_of[key] = len(light)
                light.append(fine)
            ids.append(corner_of[key])
        out.append(ids)
        for q in [q for q in room.quads if q[4] < len(lvl.room_textures)]:
            faces.append((q[4], [ids[i] for i in q[:4]]))
        for t in [t for t in room.triangles if t[3] < len(lvl.room_textures)]:
            faces.append((t[3], [ids[i] for i in (t[0], t[1], t[2], t[2])]))
    light = np.array(light)
    bright, colour, curve = {}, {}, {}
    for t in {f[0] for f in faces}:
        pix, cols = table.sources[t][:2]
        rt = lvl.room_textures[t]
        texels = texels_of(bytes(pix), rt["w"] * 2, rt["h"] * 2)
        use = np.bincount(texels.ravel(), minlength=16) / texels.size
        c = np.array([[(x >> s) & 31 for s in (0, 5, 10)] for x in cols], float)
        colour[t] = (use, c)
        bright[t] = np.array([np.clip(c - s, 0, 31).mean(1) @ use for s in STEPS])
        adds = planepack.rebase_adds(cols, texels.tolist(), planepack.level_curve(name))
        curve[t] = np.array([-a for a in adds], float)
    corners = np.array([f[1] for f in faces])

    def wanted(n):
        use, c = colour[faces[n][0]]
        lit = light[corners[n]] @ WEIGHTS
        return np.clip(c[None] * lit[:, None, None] / BASE, 0, 31).mean(2) @ use

    aims = {}

    def miss(n, lights, absolute=False):
        if n not in aims:
            aims[n] = wanted(n)
        t = faces[n][0]
        steps = np.interp(lights[corners[n]], np.arange(len(curve[t])), curve[t])
        e = np.interp(steps @ WEIGHTS, STEPS, bright[t]) - aims[n]
        return np.abs(e).mean() * 255 / 31 if absolute else (e * e).sum()

    shadow = [n for n in range(len(faces)) if light[corners[n]].min() <= DARK and np.ptp(light[corners[n]]) >= ACROSS]
    of = collections.defaultdict(list)
    for n in range(len(faces)):
        for k in set(faces[n][1]):
            of[k].append(n)
    now = np.round(light * STEPS_A_LEVEL) / STEPS_A_LEVEL
    moving = sorted({k for n in shadow for k in faces[n][1]})
    flat = [n for n in range(len(faces)) if light[corners[n]].max() <= DARK and np.ptp(light[corners[n]]) < ACROSS]
    held = {k for n in flat for k in faces[n][1]} if FLAT_CAP is not None else set()
    limit = now + float(FLAT_CAP or 0)
    before = np.mean([miss(n, now, True) for n in shadow]) if shadow else 0
    for _ in range(6):
        changed = 0
        for k in moving:
            was = now[k]
            best = None
            for l in np.clip(was + MOVES, 0, 31):
                if k in held and l > limit[k] + 1e-9:
                    continue
                now[k] = l
                e = sum(miss(n, now) for n in of[k])
                if best is None or e < best[0] - 1e-6:
                    best = (e, l)
            now[k] = best[1]
            changed += best[1] != was
        if not changed:
            break
    after = np.mean([miss(n, now, True) for n in shadow]) if shadow else 0
    print(f"{name}: {len(shadow)} shadow faces drawn whole, off the PlayStation's by {before:.1f} of 255, {after:.1f} with "
          f"{int((np.abs(now - light) > .6).sum())} of {len(light)} corners moved")
    return [{tuple(v): float(now[k]) for v, k in zip(room.vertices, ids)} for room, ids in zip(lvl.rooms, out)]
