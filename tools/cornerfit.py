"""Room corners' lights in quarters or eighths of a level (FINE_LIGHT=1, FINE_STEPS=4 or 8, OPEN_ISSUES 398): the PlayStation's own 8-bit
light, and round shadow edges moved so that a face drawn whole, its steps off falling evenly between its
corners as VDP1's gouraud does, lies nearest the PlayStation's picture, whose light falls evenly.

fit(lvl, psx, name, keep) -> per room {(x, y, z, color16): light 0 .. 31 in steps of a level}, after pack_level.ps1_light;
keep: (room, vertex) pairs whose corners stay where they are (the hand-placed lights' with LIGHTS_LAST=1, the curve
tool's option 3).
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


def fit(lvl, psx, name, keep=()):
    table = pack_level.TextureTable(lvl)
    table.ps1_art(psx)
    if pack_level.crunch_lab() and pack_level.hue_rows():      # else its shades are the plain pictures' (shade_source)
        table.room_art()
    corner_of, light, faces, kept = {}, [], [], set()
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
            if (room.index, i) in keep:
                kept.add(corner_of[key])
        out.append(ids)
        for q in [q for q in room.quads if q[4] < len(lvl.room_textures)]:
            faces.append((q[4], [ids[i] for i in q[:4]]))
        for t in [t for t in room.triangles if t[3] < len(lvl.room_textures)]:
            faces.append((t[3], [ids[i] for i in (t[0], t[1], t[2], t[2])]))
    light = np.array(light)
    bright, colour, curve, base = {}, {}, {}, {}
    for t in {f[0] for f in faces}:
        pix, cols = table.sources[t][:2]
        rt = lvl.room_textures[t]
        texels = texels_of(bytes(pix), rt["w"] * 2, rt["h"] * 2)
        use = np.bincount(texels.ravel(), minlength=16) / texels.size
        c = np.array([[(x >> s) & 31 for s in (0, 5, 10)] for x in cols], float)
        colour[t] = (use, c)
        bright[t] = (np.clip(c[None] - STEPS[:, None, None], 0, 31).mean(2)[:, None, :] @ use)[:, 0]   # a dot product a step
        adds = planepack.rebase_adds(cols, texels.tolist(), planepack.level_curve(name))
        if table.entries[t][3] & pack_level.TEX_ATTR_DARK_ROCK:
            adds, base[t] = planepack.rock_adds(cols, texels.tolist()), planepack.ROCK_BASE
        curve[t] = np.array([-a for a in adds], float)
    corners = np.array([f[1] for f in faces])

    def wanted(n):
        use, c = colour[faces[n][0]]
        lit = light[corners[n]] @ WEIGHTS
        return np.clip(c[None] * lit[:, None, None] / base.get(faces[n][0], BASE), 0, 31).mean(2) @ use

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
    moving = sorted({k for n in shadow for k in faces[n][1]} - kept)
    before = np.mean([miss(n, now, True) for n in shadow]) if shadow else 0

    # miss() for many faces at once, each with its own corners' lights, and to the bit as miss() reckons it:
    # the corners' steps from a table of every light a corner can have (a step of the fit's apart), the
    # weights a matrix product per face (the BLAS call miss() makes), the brightness interpolated as np.interp does.
    textures = sorted(curve) or [None]
    tex_of = {t: i for i, t in enumerate(textures)}
    face_tex = np.array([tex_of[f[0]] for f in faces])
    lowest = int(np.floor(min(now.min(), 0) * STEPS_A_LEVEL))
    grid = np.arange(lowest, int(np.ceil(max(now.max(), 31) * STEPS_A_LEVEL)) + 1) / STEPS_A_LEVEL
    step_of = np.array([np.interp(grid, np.arange(len(curve[t])), curve[t]) if t in curve else grid for t in textures])
    brights = np.array([bright[t] if t in bright else STEPS for t in textures])
    slopes = (brights[:, 1:] - brights[:, :-1]) / (STEPS[1:] - STEPS[:-1])
    aim = np.zeros((len(faces), WEIGHTS.shape[1]))

    def misses(ns, lights):
        q = np.rint(lights * STEPS_A_LEVEL).astype(np.int64) - lowest
        tex = face_tex[ns]
        steps = np.ascontiguousarray(step_of[tex[:, None], q])
        across = (steps[:, None, :] @ WEIGHTS)[:, 0, :]
        j = np.searchsorted(STEPS, across, side="right") - 1
        inside = np.clip(j, 0, len(STEPS) - 2)
        at = np.clip(j, 0, len(STEPS) - 1)
        t = tex[:, None]
        got = np.where(across < STEPS[0], brights[t, 0],
                       np.where(across >= STEPS[-1], brights[t, -1],
                                np.where(across == STEPS[at], brights[t, at],
                                         slopes[t, inside] * (across - STEPS[inside]) + brights[t, inside])))
        e = got - aim[ns]
        return (e * e).sum(axis=1)

    for n in {n for k in moving for n in of[k]}:
        aim[n] = aims[n] if n in aims else wanted(n)
    if moving and not (np.rint(now * STEPS_A_LEVEL) / STEPS_A_LEVEL == now).all():
        raise ValueError("corner lights off the fit's steps")
    # The corners are fitted one at a time, in order, each seeing the lights of those before it as they
    # were left. A corner's fit reads only the lights of the corners on its faces, so it can be fitted
    # together with others none of which shares a face with it: in waves, a corner one wave after the last
    # of the earlier corners it shares a face with. Each wave sees what one at a time would have shown it.
    wave_of = {}
    for k in moving:
        earlier = {j for n in of[k] for j in faces[n][1] if j < k and j in wave_of}
        wave_of[k] = 1 + max((wave_of[j] for j in earlier), default=-1)
    waves = [[] for _ in range(1 + max(wave_of.values(), default=-1))]
    for k in moving:
        waves[wave_of[k]].append(k)
    # A corner left where it was, none of whose face's corners has moved since, would be left there again:
    # it is fitted again only when one has (stale).
    beside = {k: np.array(sorted({j for n in of[k] for j in faces[n][1]} - {k}), np.int64) for k in moving}
    stale = np.ones(len(light), bool)
    trials = len(MOVES)
    for _ in range(6):
        changed = 0
        for ks in waves:
            ks = np.array([k for k in ks if stale[k]])
            if not len(ks):
                continue
            seat = np.concatenate([np.full(len(of[k]), i) for i, k in enumerate(ks)])    # each (corner, face) pair's corner
            place = np.concatenate([np.arange(len(of[k])) for k in ks])                # ... and its face's place in of[k]
            ns = np.concatenate([of[k] for k in ks])
            was = now[ks]
            lights = np.clip(was[:, None] + MOVES, 0, 31)                          # corners x trials
            tried = np.where((corners[ns] == ks[seat][:, None])[None], lights.T[:, seat, None], now[corners[ns]][None])
            each = misses(np.tile(ns, trials), tried.reshape(-1, 4)).reshape(trials, len(ns))
            sums = np.zeros((trials, len(ks)))
            for f in range(place.max() + 1):  # added face by face, as sum() adds them
                at = place == f
                sums[:, seat[at]] += each[:, at]
            best_e, best = sums[0], lights[:, 0]
            for m in range(1, trials):
                better = sums[m] < best_e - 1e-6
                best_e, best = np.where(better, sums[m], best_e), np.where(better, lights[:, m], best)
            now[ks] = best
            moved = best != was
            changed += int(moved.sum())
            stale[ks[~moved]] = False
            for k in ks[moved]:
                stale[beside[k]] = True
        if not changed:
            break
    after = np.mean([miss(n, now, True) for n in shadow]) if shadow else 0
    print(f"{name}: {len(shadow)} shadow faces drawn whole, off the PlayStation's by {before:.1f} of 255, {after:.1f} with "
          f"{int((np.abs(now - light) > .6).sum())} of {len(light)} corners moved")
    return [{tuple(v): float(now[k]) for v, k in zip(room.vertices, ids)} for room, ids in zip(lvl.rooms, out)]
